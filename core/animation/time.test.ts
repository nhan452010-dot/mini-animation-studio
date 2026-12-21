import { describe, expect, it } from 'vitest';
import { keyframes, loopPhase, pingPong, progress, secondsToFrames, tween, framesToSeconds, remapFrame } from './time';
import { Easing } from './easing';
import { lerp3, type Vec3 } from './math/vec';

describe('time', () => {
  it('converts seconds and frames', () => {
    expect(secondsToFrames(2.5, 30)).toBe(75);
    expect(framesToSeconds(45, 30)).toBe(1.5);
    expect(remapFrame(20, 10, 2)).toBe(20);
  });
  it('progress is clamped and eased', () => {
    expect(progress(5, 10, 20)).toBe(0);
    expect(progress(20, 10, 20)).toBe(0.5);
    expect(progress(40, 10, 20)).toBe(1);
    expect(progress(20, 10, 20, { easing: Easing.quad.in })).toBeCloseTo(0.25);
    expect(progress(40, 10, 20, { clamp: false })).toBe(1.5);
    expect(progress(10, 10, 0)).toBe(1);
    expect(tween(15, 10, 10, 100, 200)).toBe(150);
  });
  it('keyframes hold, interpolate and support custom mixers', () => {
    const keys = [{ frame: 0, value: 0 }, { frame: 10, value: 10 }, { frame: 20, value: 0, easing: Easing.quad.in }];
    expect(keyframes(-5, keys)).toBe(0);
    expect(keyframes(5, keys)).toBe(5);
    expect(keyframes(15, keys)).toBeCloseTo(10 - 10 * 0.25);
    expect(keyframes(99, keys)).toBe(0);
    const v = keyframes<Vec3>(5, [{ frame: 0, value: [0, 0, 0] }, { frame: 10, value: [2, 4, 6] }], lerp3);
    expect(v).toEqual([1, 2, 3]);
    expect(() => keyframes(0, [])).toThrow();
  });
  it('loops and ping-pongs', () => {
    expect(loopPhase(35, 30)).toBeCloseTo(5 / 30);
    expect(loopPhase(-5, 30)).toBeCloseTo(25 / 30);
    expect(pingPong(0, 20)).toBe(0);
    expect(pingPong(10, 20)).toBe(1);
    expect(pingPong(15, 20)).toBe(0.5);
  });
});
