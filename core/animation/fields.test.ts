import { describe, expect, it } from 'vitest';
import { createWindField, windBend } from './wind';
import { ballistic, createParticleSystem } from './particles';
import { createFixedStepSimulation } from './simulation';
import { length3 } from './math/vec';

describe('wind', () => {
  it('is deterministic and blows along its direction on average', () => {
    const w = createWindField({ seed: 1, direction: [1, 0, 0], strength: 2 });
    expect(w.sample([1, 2, 3], 4.5)).toEqual(createWindField({ seed: 1, direction: [1, 0, 0], strength: 2 }).sample([1, 2, 3], 4.5));
    let mean = 0;
    for (let i = 0; i < 400; i++) mean += w.sample([i * 0.37, 0, i * 0.11], i * 0.1)[0];
    expect(mean / 400).toBeGreaterThan(1.5);
  });
  it('without gusts or turbulence it is uniform', () => {
    const w = createWindField({ direction: [0, 0, 2], strength: 3, gustStrength: 0, turbulence: 0 });
    expect(w.sample([5, 5, 5], 9)).toEqual([0, 0, 3]);
  });
  it('gusts travel downwind and stay in [0,1]', () => {
    const w = createWindField({ seed: 2, strength: 2, gustTravelSpeed: 4 });
    for (let i = 0; i < 200; i++) {
      const g = w.gust([i * 0.5, 0, 0], i * 0.05);
      expect(g >= 0 && g <= 1).toBe(true);
    }
    // A point 4 units downwind sees the same gust 1 second later.
    expect(w.gust([4, 0, 0], 3)).toBeCloseTo(w.gust([0, 0, 0], 2), 9);
  });
  it('looping wind repeats', () => {
    const w = createWindField({ seed: 3, loopSeconds: 4 });
    const a = w.sample([1, 1, 1], 0.7), b = w.sample([1, 1, 1], 4.7);
    a.forEach((v, i) => expect(v).toBeCloseTo(b[i], 9));
  });
  it('bending is capped', () => {
    expect(windBend([0.1, 0, 0], 1)).toEqual([0.1, 0, 0]);
    expect(length3(windBend([100, 0, 0], 1, 2, 1, 0.5))).toBeCloseTo(1);
    expect(windBend([1, 0, 0], 0)).toEqual([0, 0, 0]);
  });
});

describe('particles', () => {
  it('ballistic motion with drag matches numerical integration', () => {
    const g = [0, -9.81, 0] as const, k = 0.8;
    let p = [0, 0, 0], v = [3, 8, -1];
    const dt = 1e-4;
    for (let t = 0; t < 1.5 - 1e-12; t += dt) {
      const a = v.map((vi, i) => g[i] - k * vi);
      v = v.map((vi, i) => vi + a[i] * dt);
      p = p.map((pi, i) => pi + v[i] * dt);
    }
    const exact = ballistic([0, 0, 0], [3, 8, -1], g, k, 1.5);
    exact.position.forEach((x, i) => expect(x).toBeCloseTo(p[i], 2));
    const noDrag = ballistic([0, 0, 0], [1, 0, 0], [0, -10, 0], 0, 2);
    expect(noDrag.position).toEqual([2, -20, 0]);
  });
  it('particle state is a pure function of (index, time)', () => {
    const sys = createParticleSystem({ seed: 4, count: 50, lifetime: [1, 2], turbulence: 0.3, gravity: [0, -1, 0], drag: 0.2, emitter: { type: 'sphere', radius: 1 } });
    const t = 3.21;
    const forward = sys.at(t);
    sys.at(10); sys.at(0.5);
    const again = sys.at(t);
    expect(again).toEqual(forward);
    const other = createParticleSystem({ seed: 4, count: 50, lifetime: [1, 2], turbulence: 0.3, gravity: [0, -1, 0], drag: 0.2, emitter: { type: 'sphere', radius: 1 } });
    expect(other.particle(7, t)).toEqual(forward[7]);
  });
  it('continuous emission is steady and respects lifetimes', () => {
    const sys = createParticleSystem({ count: 100, lifetime: [1, 1], speed: [1, 1] });
    expect(sys.at(0).filter((p) => p.alive).length).toBeLessThanOrEqual(2);
    const alive = sys.at(5).filter((p) => p.alive).length;
    expect(alive).toBeGreaterThan(95);
    for (const p of sys.at(5)) if (p.alive) expect(p.age).toBeLessThan(1);
    const warm = createParticleSystem({ count: 100, lifetime: [1, 1], prewarm: true });
    expect(warm.at(0).filter((p) => p.alive).length).toBeGreaterThan(95);
  });
  it('burst mode spawns once', () => {
    const sys = createParticleSystem({ count: 20, lifetime: [1, 2], mode: 'burst', emitter: { type: 'box', size: [1, 1, 1] } });
    expect(sys.at(0.5).every((p) => p.alive)).toBe(true);
    expect(sys.at(2.5).some((p) => p.alive)).toBe(false);
    expect(() => createParticleSystem({ count: 1, lifetime: [0, 1] })).toThrow();
  });
  it('each particle gets a fresh random spawn per cycle', () => {
    const sys = createParticleSystem({ seed: 1, count: 1, lifetime: [1, 1], emitter: { type: 'disc', radius: 5 } });
    expect(sys.particle(0, 0.1).position).not.toEqual(sys.particle(0, 1.1).position);
    expect(sys.particle(0, 1.1).cycle).toBe(sys.particle(0, 0.1).cycle + 1);
  });
});

describe('fixed-step simulation', () => {
  type S = { x: number; v: number };
  const make = () =>
    createFixedStepSimulation<S>({
      initial: { x: 1, v: 0 },
      step: (s, dt) => ({ v: s.v - 4 * s.x * dt, x: s.x + (s.v - 4 * s.x * dt) * dt }),
      dt: 1 / 240,
      checkpointEvery: 30,
      interpolate: (a, b, t) => ({ x: a.x + (b.x - a.x) * t, v: a.v + (b.v - a.v) * t }),
    });
  it('results do not depend on query order', () => {
    const a = make(), b = make();
    const forward = [0.5, 1, 2, 3.3].map((t) => a.stateAt(t));
    const backward = [3.3, 2, 1, 0.5].map((t) => b.stateAt(t)).reverse();
    expect(forward).toEqual(backward);
    expect(a.stateAtFrame(45, 30)).toEqual(b.stateAt(1.5));
  });
  it('approximates the analytic oscillator', () => {
    const sim = make();
    expect(sim.stateAt(1).x).toBeCloseTo(Math.cos(2), 2);
    expect(sim.stateAt(0)).toEqual({ x: 1, v: 0 });
  });
});
