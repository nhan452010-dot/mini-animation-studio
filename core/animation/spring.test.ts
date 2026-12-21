import { describe, expect, it } from 'vitest';
import { dampingRatio, spring, springFromDuration, springSettleTime, springState, springDurationInFrames } from './spring';

/** Reference: RK4 integration of m x'' + c x' + k (x - to) = 0 with a tiny step. */
const rk4 = (T: number, from: number, to: number, m: number, k: number, c: number, v0 = 0) => {
  let x = from, v = v0;
  const dt = 1e-4;
  const acc = (x: number, v: number) => (-k * (x - to) - c * v) / m;
  for (let t = 0; t < T - 1e-12; t += dt) {
    const k1x = v, k1v = acc(x, v);
    const k2x = v + (dt / 2) * k1v, k2v = acc(x + (dt / 2) * k1x, v + (dt / 2) * k1v);
    const k3x = v + (dt / 2) * k2v, k3v = acc(x + (dt / 2) * k2x, v + (dt / 2) * k2v);
    const k4x = v + dt * k3v, k4v = acc(x + dt * k3x, v + dt * k3v);
    x += (dt / 6) * (k1x + 2 * k2x + 2 * k3x + k4x);
    v += (dt / 6) * (k1v + 2 * k2v + 2 * k3v + k4v);
  }
  return { x, v };
};

describe('spring', () => {
  const regimes = [
    { name: 'underdamped', mass: 1, stiffness: 120, damping: 6 },
    { name: 'critical', mass: 1, stiffness: 100, damping: 20 },
    { name: 'overdamped', mass: 2, stiffness: 50, damping: 40 },
  ];
  for (const r of regimes) {
    it(`matches numerical integration (${r.name})`, () => {
      for (const T of [0.05, 0.3, 0.9]) {
        const ref = rk4(T, 2, -1, r.mass, r.stiffness, r.damping, 3);
        const s = springState(T, 2, -1, r, 3);
        expect(s.value).toBeCloseTo(ref.x, 5);
        expect(s.velocity).toBeCloseTo(ref.v, 4);
      }
    });
  }
  it('classifies damping ratio', () => {
    expect(dampingRatio({ stiffness: 100, damping: 20 })).toBeCloseTo(1);
    expect(dampingRatio({ stiffness: 100, damping: 5 })).toBeLessThan(1);
  });
  it('starts at from, settles at to and is frame-rate independent', () => {
    expect(spring({ frame: 0, fps: 30 })).toBe(0);
    expect(spring({ frame: 300, fps: 30 })).toBeCloseTo(1, 6);
    // Frame 15 @ 30fps and frame 30 @ 60fps are the same instant.
    expect(spring({ frame: 15, fps: 30 })).toBe(spring({ frame: 30, fps: 60 }));
    expect(spring({ frame: 10, fps: 30, delay: 10 })).toBe(0);
  });
  it('overshoot clamping never passes the target', () => {
    for (let f = 0; f < 120; f++) {
      expect(spring({ frame: f, fps: 30, config: { damping: 2, overshootClamping: true } })).toBeLessThanOrEqual(1);
    }
    let peak = 0;
    for (let f = 0; f < 120; f++) peak = Math.max(peak, spring({ frame: f, fps: 30, config: { damping: 2 } }));
    expect(peak).toBeGreaterThan(1.3);
  });
  it('settle time and duration parameterization', () => {
    const t = springSettleTime({ stiffness: 100, damping: 20 });
    expect(t).toBeGreaterThan(0.5);
    expect(t).toBeLessThan(1.5);
    expect(Math.abs(springState(t, 0, 1, { stiffness: 100, damping: 20 }).value - 1)).toBeLessThan(0.001);
    expect(springDurationInFrames(30, { stiffness: 100, damping: 20 })).toBe(Math.ceil(t * 30));
    const cfg = springFromDuration(0.5, 0);
    expect(dampingRatio(cfg)).toBeCloseTo(1);
    expect(dampingRatio(springFromDuration(0.5, 0.3))).toBeCloseTo(0.7);
    expect(dampingRatio(springFromDuration(0.5, -0.5))).toBeCloseTo(2);
    expect(() => springState(1, 0, 1, { mass: 0 })).toThrow();
  });
});
