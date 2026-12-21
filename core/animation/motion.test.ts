import { describe, expect, it } from 'vitest';
import { wave, dampedOscillation, wiggle, pulse } from './oscillate';
import { anticipate, followThrough, overlapFrame, dragChain, inertia, inertiaVelocity, smoothFollow, smoothFollowVec } from './principles';
import { staggerDelay, staggeredProgress, staggerTotalDuration } from './stagger';
import { createTimeline, sequence } from './timeline';
import { blendNumbers, blendVectors, crossfade, additive } from './blend';

describe('oscillate', () => {
  it('produces the documented wave shapes', () => {
    expect(wave(0.25)).toBeCloseTo(1);
    expect(wave(0.25, { shape: 'triangle' })).toBeCloseTo(1);
    expect(wave(0.75, { shape: 'triangle' })).toBeCloseTo(-1);
    expect(wave(0, { shape: 'saw' })).toBeCloseTo(-1);
    expect(wave(0.1, { shape: 'square' })).toBe(1);
    expect(wave(0.6, { shape: 'square' })).toBe(-1);
    expect(wave(0.5, { frequency: 2, amplitude: 3, offset: 1 })).toBeCloseTo(1);
  });
  it('damped oscillation decays', () => {
    expect(dampedOscillation(-1)).toBe(0);
    const early = Math.max(...Array.from({ length: 30 }, (_, i) => Math.abs(dampedOscillation(i / 60))));
    const late = Math.max(...Array.from({ length: 30 }, (_, i) => Math.abs(dampedOscillation(2 + i / 60))));
    expect(late).toBeLessThan(early * 0.01);
  });
  it('wiggle is deterministic, smooth and bounded', () => {
    expect(wiggle(1.3, { seed: 2 })).toBe(wiggle(1.3, { seed: 2 }));
    expect(wiggle(1.3, { seed: 2 })).not.toBe(wiggle(1.3, { seed: 3 }));
    for (let i = 0; i < 300; i++) {
      const t = i / 30;
      expect(Math.abs(wiggle(t, { amplitude: 5 }))).toBeLessThanOrEqual(5);
      expect(Math.abs(wiggle(t + 1 / 30) - wiggle(t))).toBeLessThan(0.3);
    }
  });
  it('pulse with and without soft edges', () => {
    expect(pulse(0.2, 1, 0.5)).toBe(1);
    expect(pulse(0.7, 1, 0.5)).toBe(0);
    expect(pulse(0.05, 1, 0.5, 0.1)).toBeCloseTo(0.5);
    expect(pulse(0.25, 1, 0.5, 0.1)).toBe(1);
  });
});

describe('principles', () => {
  it('anticipation dips first, then lands', () => {
    const ys = Array.from({ length: 101 }, (_, i) => anticipate(i / 100, { amount: 0.2 }));
    expect(ys[0]).toBeCloseTo(0);
    expect(ys[100]).toBeCloseTo(1);
    expect(Math.min(...ys)).toBeCloseTo(-0.2, 2);
    const withOver = Array.from({ length: 101 }, (_, i) => anticipate(i / 100, { overshoot: 0.1 }));
    expect(Math.max(...withOver)).toBeCloseTo(1.1, 2);
    expect(withOver[100]).toBeCloseTo(1);
  });
  it('follow-through starts at the stop and decays', () => {
    expect(followThrough(10, 30, 20)).toBe(0);
    expect(Math.abs(followThrough(25, 30, 20))).toBeGreaterThan(0.1);
    expect(Math.abs(followThrough(200, 30, 20))).toBeLessThan(1e-3);
  });
  it('overlapping action lags each link', () => {
    expect(overlapFrame(30, 2, 4)).toBe(22);
    expect(dragChain(10, 3, 2, (f) => f)).toEqual([10, 8, 6]);
  });
  it('inertia converges to v / friction', () => {
    expect(inertia(0, 10)).toBe(0);
    expect(inertia(100, 10, 2)).toBeCloseTo(5);
    expect(inertia(1, 10, 0)).toBe(10);
    expect(inertiaVelocity(1, 10, 2)).toBeCloseTo(10 * Math.exp(-2));
  });
  it('smoothFollow is order independent and converges', () => {
    const step = (f: number) => (f >= 30 ? 10 : 0);
    const a = smoothFollow(step, 45, 30, 0.2);
    smoothFollow(step, 90, 30, 0.2);
    expect(smoothFollow(step, 45, 30, 0.2)).toBe(a);
    expect(a).toBeGreaterThan(0);
    expect(a).toBeLessThan(10);
    expect(smoothFollow(step, 200, 30, 0.2)).toBeCloseTo(10, 3);
    expect(smoothFollow(step, 45, 30, 0)).toBe(10);
    expect(smoothFollowVec((f) => [step(f), 2 * step(f)], 200, 30, 0.2)[1]).toBeCloseTo(20, 2);
  });
});

describe('stagger', () => {
  it('computes delays for list origins', () => {
    expect([0, 1, 2, 3, 4].map((i) => staggerDelay(i, 5, { each: 2 }))).toEqual([0, 2, 4, 6, 8]);
    expect([0, 1, 2, 3, 4].map((i) => staggerDelay(i, 5, { each: 2, from: 'end' }))).toEqual([8, 6, 4, 2, 0]);
    expect([0, 1, 2, 3, 4].map((i) => staggerDelay(i, 5, { each: 2, from: 'center' }))).toEqual([4, 2, 0, 2, 4]);
    expect([0, 1, 2, 3, 4].map((i) => staggerDelay(i, 5, { each: 2, from: 'edges' }))).toEqual([0, 2, 4, 2, 0]);
    expect(staggerDelay(3, 5, { each: 2, from: 1 })).toBe(4);
    expect(staggerDelay(0, 1)).toBe(0);
  });
  it('supports grids and seeded random order', () => {
    // 3x3 grid from the center: corners are farthest.
    const d = (i: number) => staggerDelay(i, 9, { each: 1, grid: [3, 3], from: 'center' });
    expect(d(4)).toBe(0);
    expect(d(0)).toBeCloseTo(Math.SQRT2);
    expect(d(1)).toBeCloseTo(1);
    const r1 = Array.from({ length: 10 }, (_, i) => staggerDelay(i, 10, { from: 'random', seed: 3 }));
    const r2 = Array.from({ length: 10 }, (_, i) => staggerDelay(i, 10, { from: 'random', seed: 3 }));
    expect(r1).toEqual(r2);
    expect(Math.max(...r1)).toBeLessThanOrEqual(27);
  });
  it('per-item progress and total duration', () => {
    expect(staggeredProgress(10, 2, 5, 0, 10, { each: 5 })).toBe(0);
    expect(staggeredProgress(15, 2, 5, 0, 10, { each: 5 })).toBe(0.5);
    expect(staggerTotalDuration(5, 10, { each: 5 })).toBe(30);
  });
});

describe('timeline', () => {
  it('places segments relatively and absolutely', () => {
    const tl = createTimeline()
      .add('intro', 30)
      .add('title', 40, '-=10')
      .add('bg', 70, '<')
      .add('detail', 20, '>intro+=5')
      .add('outro', 15, '@title+=2')
      .add('end', 10, 200)
      .build();
    expect(tl.get('title').start).toBe(20);
    expect(tl.get('bg').start).toBe(20);
    expect(tl.get('detail').start).toBe(35);
    expect(tl.get('outro').start).toBe(22);
    expect(tl.duration).toBe(210);
    expect(tl.progress('title', 40)).toBe(0.5);
    expect(tl.localFrame('title', 25)).toBe(5);
    expect(tl.active(25).sort()).toEqual(['bg', 'intro', 'outro', 'title'].sort());
    expect(tl.markers().end).toBe(200);
  });
  it('rejects invalid input', () => {
    expect(() => createTimeline().add('a', 1).add('a', 1)).toThrow();
    expect(() => createTimeline().add('a', 1, '@missing')).toThrow();
    expect(() => createTimeline().add('a', 1, 'garbage')).toThrow();
    expect(() => createTimeline().build().get('x')).toThrow();
  });
  it('builds simple sequences', () => {
    expect(sequence([10, 20, 5], -2).map((s) => s.start)).toEqual([0, 8, 26]);
  });
});

describe('blend', () => {
  it('blends numbers and vectors', () => {
    expect(blendNumbers([0, 10], [1, 3])).toBeCloseTo(7.5);
    expect(blendNumbers([4, 10], [0, 0])).toBe(4);
    expect(blendVectors([[0, 0], [2, 4]], [1, 1])).toEqual([1, 2]);
    expect(additive(1, [2, 3], [0.5])).toBe(5);
  });
  it('crossfades two live animations', () => {
    const a = (f: number) => f;
    const b = (f: number) => 100 + f;
    const mix = (x: number, y: number, t: number) => x + (y - x) * t;
    expect(crossfade(5, a, b, 10, 10, mix)).toBe(5);
    expect(crossfade(25, a, b, 10, 10, mix)).toBe(125);
    expect(crossfade(15, a, b, 10, 10, mix)).toBeCloseTo(65);
  });
});
