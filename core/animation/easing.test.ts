import { describe, expect, it } from 'vitest';
import { Easing, cubicBezier, easingNames, getEasing, steps, power, chainEasing, reverseEasing, inOut, backOut } from './easing';

describe('easing', () => {
  it('every named easing maps 0 -> 0 and 1 -> 1 and clamps input', () => {
    for (const name of easingNames) {
      const e = getEasing(name);
      expect(e(0), name).toBe(0);
      expect(e(1), name).toBe(1);
      expect(e(-1), name).toBe(0);
      expect(e(2), name).toBe(1);
    }
  });
  it('non-overshooting families are monotonic', () => {
    for (const fam of ['quad', 'cubic', 'quart', 'quint', 'sine', 'expo', 'circ'] as const) {
      for (const v of ['in', 'out', 'inOut'] as const) {
        const e = Easing[fam][v];
        let prev = -Infinity;
        for (let i = 0; i <= 200; i++) {
          const y = e(i / 200);
          expect(y).toBeGreaterThanOrEqual(prev - 1e-12);
          prev = y;
        }
      }
    }
  });
  it('inOut curves are point-symmetric around 0.5', () => {
    for (const fam of ['quad', 'cubic', 'sine', 'expo', 'circ', 'back', 'elastic', 'bounce'] as const) {
      const e = Easing[fam].inOut;
      for (const t of [0.1, 0.25, 0.4]) expect(e(t) + e(1 - t)).toBeCloseTo(1, 6);
    }
  });
  it('back overshoots, elastic oscillates', () => {
    const samples = Array.from({ length: 101 }, (_, i) => Easing.back.out(i / 100));
    expect(Math.max(...samples)).toBeGreaterThan(1.05);
    expect(Math.max(...Array.from({ length: 101 }, (_, i) => backOut(0.5)(i / 100)))).toBeLessThan(Math.max(...samples));
    expect(Math.min(...Array.from({ length: 101 }, (_, i) => Easing.back.in(i / 100)))).toBeLessThan(-0.05);
  });
  it('cubicBezier matches known curves', () => {
    const lin = cubicBezier(0, 0, 1, 1);
    for (const t of [0.1, 0.33, 0.77]) expect(lin(t)).toBeCloseTo(t, 5);
    const ease = cubicBezier(0.42, 0, 0.58, 1);
    expect(ease(0.5)).toBeCloseTo(0.5, 5);
    expect(ease(0.25) + ease(0.75)).toBeCloseTo(1, 5);
    // CSS "ease" at 0.5 is ~0.8024.
    expect(cubicBezier(0.25, 0.1, 0.25, 1)(0.5)).toBeCloseTo(0.8024, 3);
    expect(() => cubicBezier(1.5, 0, 0, 1)).toThrow();
  });
  it('steps, power and combinators', () => {
    const s = steps(4);
    expect([0, 0.2, 0.25, 0.6, 0.99, 1].map(s)).toEqual([0, 0, 0.25, 0.5, 0.75, 1]);
    expect(steps(4, 'start')(0.1)).toBe(0.25);
    expect(power(2).in(0.5)).toBeCloseTo(0.25);
    const c = chainEasing(Easing.linear, Easing.linear, 0.5, 0.2);
    expect(c(0.5)).toBeCloseTo(0.2);
    expect(c(1)).toBeCloseTo(1);
    expect(reverseEasing(Easing.quad.in)(0.5)).toBeCloseTo(Easing.quad.out(0.5));
    expect(inOut(Easing.quad.in)(0.25)).toBeCloseTo(Easing.quad.inOut(0.25));
    expect(() => getEasing('nope.in')).toThrow();
  });
});
