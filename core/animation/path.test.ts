import { describe, expect, it } from 'vitest';
import { createBezierPath, createCatmullRomPath, createPolylinePath, rotationMinimizingFrames } from './path';
import { distance3, dot3, length3, type Vec3 } from './math/vec';
import { createMorph, alignPolygon, polylineLength, regularPolygon, resample, signedArea, centroid, toSvgPath, interpolateShapes } from './shape';
import { mixColor, parseHex, sampleGradient, toHex, toCss } from './color';

const pts: Vec3[] = [[0, 0, 0], [4, 1, 0], [6, 5, 2], [2, 8, 3], [-3, 6, 1]];

describe('path', () => {
  it('polyline length and constant-speed sampling', () => {
    const p = createPolylinePath([[0, 0, 0], [3, 0, 0], [3, 4, 0]]);
    expect(p.length).toBeCloseTo(7);
    expect(p.pointAt(3 / 7)).toEqual([3, 0, 0]);
    const closed = createPolylinePath([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], { closed: true });
    expect(closed.length).toBeCloseTo(4);
    expect(distance3(closed.pointAt(1.25), closed.pointAt(0.25))).toBeLessThan(1e-9);
  });
  it('Catmull-Rom passes through every control point', () => {
    const p = createCatmullRomPath(pts);
    pts.forEach((c, i) => expect(distance3(p.pointAtParam(i), c)).toBeLessThan(1e-9));
    expect(distance3(p.pointAt(0), pts[0])).toBeLessThan(1e-9);
    expect(distance3(p.pointAt(1), pts[4])).toBeLessThan(1e-9);
  });
  it('arc-length parameterization gives near-constant speed', () => {
    const p = createCatmullRomPath(pts);
    const s = p.sample(101);
    const d = s.slice(1).map((q, i) => distance3(q, s[i]));
    const mean = d.reduce((a, b) => a + b) / d.length;
    for (const x of d) expect(Math.abs(x - mean) / mean).toBeLessThan(0.01);
    expect(mean * 100).toBeCloseTo(p.length, 1);
  });
  it('paramToU inverts pointAt', () => {
    const p = createCatmullRomPath(pts);
    for (const s of [0.5, 1.7, 3.2]) expect(distance3(p.pointAt(p.paramToU(s)), p.pointAtParam(s))).toBeLessThan(1e-3);
  });
  it('closed splines loop smoothly', () => {
    const p = createCatmullRomPath([[0, 0, 0], [5, 0, 0], [5, 0, 5], [0, 0, 5]], { closed: true });
    expect(distance3(p.pointAt(0), p.pointAt(1))).toBeLessThan(1e-9);
    expect(dot3(p.tangentAt(0.999), p.tangentAt(0.001))).toBeGreaterThan(0.99);
  });
  it('Bezier endpoints and tangents', () => {
    const p = createBezierPath([{ p0: [0, 0, 0], c0: [1, 0, 0], c1: [2, 1, 0], p1: [2, 2, 0] }]);
    expect(p.pointAt(0)).toEqual([0, 0, 0]);
    expect(distance3(p.pointAt(1), [2, 2, 0])).toBeLessThan(1e-9);
    expect(dot3(p.tangentAt(0), [1, 0, 0])).toBeGreaterThan(0.99);
  });
  it('rotation-minimizing frames stay orthonormal', () => {
    const frames = rotationMinimizingFrames(createCatmullRomPath(pts), 50);
    for (const f of frames) {
      expect(length3(f.normal)).toBeCloseTo(1, 6);
      expect(Math.abs(dot3(f.normal, f.tangent))).toBeLessThan(1e-3);
      expect(length3(f.binormal)).toBeCloseTo(1, 3);
    }
  });
  it('rejects degenerate input', () => {
    expect(() => createCatmullRomPath([[0, 0, 0]])).toThrow();
    expect(() => createPolylinePath([])).toThrow();
    expect(() => createBezierPath([])).toThrow();
  });
});

describe('shape', () => {
  it('resamples evenly by arc length', () => {
    const square: [number, number][] = [[0, 0], [1, 0], [1, 1], [0, 1]];
    expect(polylineLength(square)).toBe(4);
    const r = resample(square, 8);
    expect(r.length).toBe(8);
    expect(r[1]).toEqual([0.5, 0]);
    expect(r[2]).toEqual([1, 0]);
    expect(r[7][0]).toBeCloseTo(0);
    expect(r[7][1]).toBeCloseTo(0.5);
  });
  it('aligns winding and start point', () => {
    const a = regularPolygon(6, 1);
    const b = a.slice(2).concat(a.slice(0, 2)).reverse();
    const aligned = alignPolygon(a, b);
    aligned.forEach((p, i) => { expect(p[0]).toBeCloseTo(a[i][0]); expect(p[1]).toBeCloseTo(a[i][1]); });
    expect(Math.sign(signedArea(aligned))).toBe(Math.sign(signedArea(a)));
  });
  it('morph endpoints reproduce both shapes', () => {
    const circle = regularPolygon(64, 1);
    const star = regularPolygon(5, 1, [0, 0], 0, 0.4);
    const morph = createMorph(star, circle, 80);
    const start = morph(0), end = morph(1);
    expect(start.length).toBe(80);
    expect(polylineLength(start)).toBeCloseTo(polylineLength(star), 1);
    for (const p of end) expect(Math.hypot(p[0], p[1])).toBeGreaterThan(0.99);
    expect(centroid(morph(0.5))[0]).toBeCloseTo(0, 1);
    expect(toSvgPath([[0, 0], [1, 2]], false)).toBe('M0.00 0.00 L1.00 2.00');
    expect(() => interpolateShapes([[0, 0]], [], 0.5)).toThrow();
  });
});

describe('color', () => {
  it('parses and formats hex', () => {
    expect(parseHex('#fff')).toEqual([1, 1, 1, 1]);
    expect(toHex(parseHex('#12ab9f'))).toBe('#12ab9f');
    expect(toHex(parseHex('#12ab9f80'), true)).toBe('#12ab9f80');
    expect(toCss([1, 0, 0, 0.5])).toBe('rgba(255, 0, 0, 0.5)');
    expect(() => parseHex('nope')).toThrow();
  });
  it('mixes in linear light', () => {
    // Black/white midpoint in linear light is brighter than sRGB 0.5 (~#bcbcbc).
    expect(toHex(mixColor('#000000', '#ffffff', 0.5))).toBe('#bcbcbc');
    expect(toHex(mixColor('#ff0000', '#0000ff', 0))).toBe('#ff0000');
    expect(toHex(sampleGradient([[0, '#000000'], [1, '#ffffff']], 1))).toBe('#ffffff');
    expect(toHex(sampleGradient([[0, '#000000'], [0.5, '#ff0000'], [1, '#ffffff']], 0.5))).toBe('#ff0000');
  });
});
