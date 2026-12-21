import { describe, expect, it } from 'vitest';
import { createNoise, curl2, curl3, fbm2, fbm3, loopingNoise1, loopingNoise2, ridged3 } from './noise';

describe('noise', () => {
  it('is deterministic per seed and differs between seeds', () => {
    const a = createNoise(1), b = createNoise(1), c = createNoise(2);
    expect(a.noise3(0.3, 1.7, -2.2)).toBe(b.noise3(0.3, 1.7, -2.2));
    expect(a.noise2(0.3, 1.7)).not.toBe(c.noise2(0.3, 1.7));
  });
  it('stays within [-1, 1] and is continuous', () => {
    const n = createNoise('range');
    let min = Infinity, max = -Infinity;
    for (let i = 0; i < 5000; i++) {
      const x = i * 0.0731, y = i * 0.0413, z = i * 0.0197;
      const v3 = n.noise3(x, y, z), v2 = n.noise2(x, y);
      min = Math.min(min, v3, v2); max = Math.max(max, v3, v2);
      expect(Math.abs(n.noise3(x + 1e-4, y, z) - v3)).toBeLessThan(0.01);
    }
    expect(min).toBeGreaterThanOrEqual(-1);
    expect(max).toBeLessThanOrEqual(1);
    expect(max - min).toBeGreaterThan(1); // actually varies
  });
  it('fbm and ridged are normalized', () => {
    const n = createNoise(3);
    for (let i = 0; i < 500; i++) {
      expect(Math.abs(fbm3(n, i * 0.1, i * 0.2, 0.5))).toBeLessThanOrEqual(1);
      expect(Math.abs(fbm2(n, i * 0.1, 0.3))).toBeLessThanOrEqual(1);
      const r = ridged3(n, i * 0.1, 1, 2);
      expect(r).toBeGreaterThanOrEqual(0);
      expect(r).toBeLessThanOrEqual(1);
    }
  });
  it('curl noise is (numerically) divergence free', () => {
    const n = createNoise(4);
    const h = 1e-3;
    for (const [x, y, z] of [[0.2, 0.5, 0.9], [3.1, -1.2, 0.4], [-2, 2, 2]]) {
      const div3 =
        (curl3(n, x + h, y, z)[0] - curl3(n, x - h, y, z)[0]) / (2 * h) +
        (curl3(n, x, y + h, z)[1] - curl3(n, x, y - h, z)[1]) / (2 * h) +
        (curl3(n, x, y, z + h)[2] - curl3(n, x, y, z - h)[2]) / (2 * h);
      const mag = Math.hypot(...curl3(n, x, y, z));
      expect(Math.abs(div3)).toBeLessThan(0.05 * Math.max(1, mag));
      const div2 = (curl2(n, x + h, y, z)[0] - curl2(n, x - h, y, z)[0]) / (2 * h) + (curl2(n, x, y + h, z)[1] - curl2(n, x, y - h, z)[1]) / (2 * h);
      expect(Math.abs(div2)).toBeLessThan(0.05);
    }
  });
  it('looping noise repeats exactly every period', () => {
    const n = createNoise(5);
    for (const t of [0, 0.37, 1.2, 2.9]) {
      expect(loopingNoise1(n, t, 3)).toBeCloseTo(loopingNoise1(n, t + 3, 3), 9);
      expect(loopingNoise2(n, 0.4, t, 3)).toBeCloseTo(loopingNoise2(n, 0.4, t + 6, 3), 9);
    }
  });
});
