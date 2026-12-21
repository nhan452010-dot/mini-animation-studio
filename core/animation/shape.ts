/**
 * Shape interpolation and morphing foundations for 2D polygons/polylines.
 * Typical use: resample two outlines to the same point count, align them,
 * then interpolate point-by-point.
 */
import type { Vec2 } from './math/vec';
import { mod } from './math/scalar';

export type Polygon = readonly Vec2[];

/** Perimeter (closed) or length (open). */
export const polylineLength = (pts: Polygon, closed = true): number => {
  let len = 0;
  const n = pts.length;
  for (let i = 0; i < (closed ? n : n - 1); i++) {
    const a = pts[i], b = pts[(i + 1) % n];
    len += Math.hypot(b[0] - a[0], b[1] - a[1]);
  }
  return len;
};

/** Signed area (positive = counter-clockwise in a Y-up system). */
export const signedArea = (pts: Polygon): number => {
  let a = 0;
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i], q = pts[(i + 1) % pts.length];
    a += p[0] * q[1] - q[0] * p[1];
  }
  return a / 2;
};

export const centroid = (pts: Polygon): Vec2 => {
  let x = 0, y = 0;
  for (const p of pts) { x += p[0]; y += p[1]; }
  return pts.length ? [x / pts.length, y / pts.length] : [0, 0];
};

/** Resamples a polyline/polygon to `count` points evenly spaced by arc length. */
export const resample = (pts: Polygon, count: number, closed = true): Vec2[] => {
  if (pts.length === 0) return [];
  if (pts.length === 1) return Array.from({ length: count }, () => pts[0]);
  const total = polylineLength(pts, closed);
  const segs = closed ? pts.length : pts.length - 1;
  const out: Vec2[] = [];
  const step = total / (closed ? count : count - 1);
  let seg = 0, segStart = 0;
  for (let k = 0; k < count; k++) {
    const d = Math.min(total, k * step);
    while (seg < segs - 1) {
      const a = pts[seg], b = pts[(seg + 1) % pts.length];
      const l = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (segStart + l >= d) break;
      segStart += l;
      seg++;
    }
    const a = pts[seg], b = pts[(seg + 1) % pts.length];
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const t = l > 0 ? Math.min(1, (d - segStart) / l) : 0;
    out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]);
  }
  return out;
};

/**
 * Rotates the point order of closed polygon `b` (and fixes its winding to match `a`)
 * so that the summed squared distance to `a` is minimal. Both must have equal length.
 */
export const alignPolygon = (a: Polygon, b: Polygon): Vec2[] => {
  if (a.length !== b.length) throw new Error('alignPolygon: point counts differ, resample first');
  let src = b.slice();
  if (Math.sign(signedArea(a)) !== Math.sign(signedArea(src))) src = src.reverse();
  const n = a.length;
  let best = 0, bestCost = Infinity;
  for (let off = 0; off < n; off++) {
    let cost = 0;
    for (let i = 0; i < n && cost < bestCost; i++) {
      const p = a[i], q = src[(i + off) % n];
      cost += (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2;
    }
    if (cost < bestCost) { bestCost = cost; best = off; }
  }
  return Array.from({ length: n }, (_, i) => src[mod(i + best, n)]);
};

/** Point-wise interpolation of two equal-length shapes. */
export const interpolateShapes = (a: Polygon, b: Polygon, t: number): Vec2[] => {
  if (a.length !== b.length) throw new Error('interpolateShapes: point counts differ');
  return a.map((p, i) => [p[0] + (b[i][0] - p[0]) * t, p[1] + (b[i][1] - p[1]) * t] as Vec2);
};

/**
 * Prepares a reusable morph between two closed outlines with any point counts.
 * Returns a function t -> polygon. Resolution defaults to the larger count (min 64).
 */
export const createMorph = (from: Polygon, to: Polygon, resolution?: number): ((t: number) => Vec2[]) => {
  const n = resolution ?? Math.max(64, from.length, to.length);
  const a = resample(from, n, true);
  const b = alignPolygon(a, resample(to, n, true));
  return (t) => interpolateShapes(a, b, t);
};

/** Regular polygon / star helper for tests and demos. */
export const regularPolygon = (sides: number, radius = 1, center: Vec2 = [0, 0], rotation = 0, innerRadius?: number): Vec2[] => {
  const pts: Vec2[] = [];
  const total = innerRadius === undefined ? sides : sides * 2;
  for (let i = 0; i < total; i++) {
    const r = innerRadius !== undefined && i % 2 === 1 ? innerRadius : radius;
    const a = rotation + (i / total) * Math.PI * 2;
    pts.push([center[0] + Math.cos(a) * r, center[1] + Math.sin(a) * r]);
  }
  return pts;
};

/** Polygon to an SVG path `d` string. */
export const toSvgPath = (pts: Polygon, closed = true, precision = 2): string =>
  pts.length === 0
    ? ''
    : pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(precision)} ${p[1].toFixed(precision)}`).join(' ') + (closed ? ' Z' : '');
