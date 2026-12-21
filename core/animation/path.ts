/**
 * Arc-length parameterized 3D paths (2D paths use z = 0): polylines, centripetal
 * Catmull-Rom splines and cubic Bezier chains. `pointAt(u)` moves at constant
 * speed for u in [0, 1], which is what camera and object motion usually needs.
 */
import { clamp01, mod } from './math/scalar';
import { type Vec3, add3, distance3, length3, lerp3, normalize3, scale3, sub3 } from './math/vec';

export interface Path {
  /** Total arc length. */
  readonly length: number;
  readonly closed: boolean;
  /** Point at normalized arc length u in [0, 1] (closed paths wrap). */
  pointAt(u: number): Vec3;
  /** Unit tangent at normalized arc length u. */
  tangentAt(u: number): Vec3;
  /** Point at raw curve parameter s in [0, segmentCount]. */
  pointAtParam(s: number): Vec3;
  /** Normalized arc length of raw parameter s. */
  paramToU(s: number): number;
  /** `count` points evenly spaced along the path (includes both ends). */
  sample(count: number): Vec3[];
  readonly segmentCount: number;
}

interface PathOptions {
  closed?: boolean;
  /** Arc-length table resolution per segment (default 64). */
  samplesPerSegment?: number;
}

/** Builds an arc-length parameterized path from a parametric evaluator over [0, segmentCount]. */
export const createPathFromEvaluator = (
  evaluate: (s: number) => Vec3,
  segmentCount: number,
  { closed = false, samplesPerSegment = 64 }: PathOptions = {},
): Path => {
  const n = Math.max(1, segmentCount * samplesPerSegment);
  const params = new Float64Array(n + 1);
  const lengths = new Float64Array(n + 1);
  let prev = evaluate(0);
  for (let i = 1; i <= n; i++) {
    const s = (i / n) * segmentCount;
    const p = evaluate(s);
    params[i] = s;
    lengths[i] = lengths[i - 1] + distance3(prev, p);
    prev = p;
  }
  const total = lengths[n];

  const uToParam = (u: number): number => {
    const x = closed ? mod(u, 1) : clamp01(u);
    if (total === 0) return x * segmentCount;
    const d = x * total;
    let lo = 0, hi = n;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (lengths[mid] <= d) lo = mid; else hi = mid;
    }
    const span = lengths[hi] - lengths[lo];
    const f = span > 0 ? (d - lengths[lo]) / span : 0;
    return params[lo] + (params[hi] - params[lo]) * f;
  };

  const paramToU = (s: number): number => {
    if (total === 0) return 0;
    const x = Math.max(0, Math.min(segmentCount, s));
    const idx = (x / segmentCount) * n;
    const i = Math.min(n - 1, Math.floor(idx));
    const f = idx - i;
    return (lengths[i] + (lengths[i + 1] - lengths[i]) * f) / total;
  };

  const pointAt = (u: number) => evaluate(uToParam(u));

  const tangentAt = (u: number): Vec3 => {
    const h = 1e-4;
    let a: number, b: number;
    if (closed) { a = u - h; b = u + h; }
    else { a = Math.max(0, u - h); b = Math.min(1, u + h); }
    const t = normalize3(sub3(pointAt(b), pointAt(a)));
    return length3(t) > 0 ? t : [0, 0, -1];
  };

  return {
    length: total,
    closed,
    segmentCount,
    pointAt,
    tangentAt,
    pointAtParam: (s) => evaluate(Math.max(0, Math.min(segmentCount, s))),
    paramToU,
    sample: (count) =>
      Array.from({ length: Math.max(2, count) }, (_, i) => pointAt(closed ? i / count : i / (Math.max(2, count) - 1))),
  };
};

/** Straight segments between points. */
export const createPolylinePath = (points: readonly Vec3[], opts: PathOptions = {}): Path => {
  if (points.length < 2) throw new Error('createPolylinePath: need at least 2 points');
  const pts = opts.closed ? [...points, points[0]] : points.slice();
  const segs = pts.length - 1;
  return createPathFromEvaluator(
    (s) => {
      const i = Math.min(segs - 1, Math.floor(s));
      return lerp3(pts[i], pts[i + 1], s - i);
    },
    segs,
    { ...opts, samplesPerSegment: opts.samplesPerSegment ?? 2 },
  );
};

/**
 * Catmull-Rom spline through all points. alpha = 0.5 (centripetal, default) avoids
 * cusps and self-intersections; 0 = uniform, 1 = chordal.
 */
export const createCatmullRomPath = (
  points: readonly Vec3[],
  { alpha = 0.5, ...opts }: PathOptions & { alpha?: number } = {},
): Path => {
  if (points.length < 2) throw new Error('createCatmullRomPath: need at least 2 points');
  const closed = opts.closed ?? false;
  const count = points.length;
  const segs = closed ? count : count - 1;
  const at = (i: number): Vec3 => {
    if (closed) return points[mod(i, count)];
    if (i < 0) return sub3(scale3(points[0], 2), points[1]);
    if (i >= count) return sub3(scale3(points[count - 1], 2), points[count - 2]);
    return points[i];
  };
  const knot = (ti: number, a: Vec3, b: Vec3) => ti + Math.max(1e-6, Math.pow(distance3(a, b), alpha));

  const evaluate = (s: number): Vec3 => {
    const i = Math.min(segs - 1, Math.max(0, Math.floor(s)));
    const f = s - i;
    const p0 = at(i - 1), p1 = at(i), p2 = at(i + 1), p3 = at(i + 2);
    const t0 = 0;
    const t1 = knot(t0, p0, p1);
    const t2 = knot(t1, p1, p2);
    const t3 = knot(t2, p2, p3);
    const t = t1 + (t2 - t1) * f;
    const mixP = (a: Vec3, b: Vec3, ta: number, tb: number): Vec3 =>
      add3(scale3(a, (tb - t) / (tb - ta)), scale3(b, (t - ta) / (tb - ta)));
    const a1 = mixP(p0, p1, t0, t1);
    const a2 = mixP(p1, p2, t1, t2);
    const a3 = mixP(p2, p3, t2, t3);
    const b1 = mixP(a1, a2, t0, t2);
    const b2 = mixP(a2, a3, t1, t3);
    return mixP(b1, b2, t1, t2);
  };
  return createPathFromEvaluator(evaluate, segs, { ...opts, closed });
};

export interface BezierSegment {
  p0: Vec3;
  c0: Vec3;
  c1: Vec3;
  p1: Vec3;
}

/** Chain of cubic Bezier segments (e.g. converted from a design tool or SVG path). */
export const createBezierPath = (segments: readonly BezierSegment[], opts: PathOptions = {}): Path => {
  if (segments.length === 0) throw new Error('createBezierPath: need at least 1 segment');
  return createPathFromEvaluator(
    (s) => {
      const i = Math.min(segments.length - 1, Math.floor(s));
      const t = s - i;
      const { p0, c0, c1, p1 } = segments[i];
      const u = 1 - t;
      const w0 = u * u * u, w1 = 3 * u * u * t, w2 = 3 * u * t * t, w3 = t * t * t;
      return [
        p0[0] * w0 + c0[0] * w1 + c1[0] * w2 + p1[0] * w3,
        p0[1] * w0 + c0[1] * w1 + c1[1] * w2 + p1[1] * w3,
        p0[2] * w0 + c0[2] * w1 + c1[2] * w2 + p1[2] * w3,
      ];
    },
    segments.length,
    opts,
  );
};

/**
 * Rotation-minimizing frames (double reflection, Wang et al. 2008) along a path.
 * Returns `count` frames with tangent / normal / binormal; avoids the sudden flips
 * of Frenet frames. Useful for ribbons, tubes and camera "up" stabilization.
 */
export const rotationMinimizingFrames = (
  path: Path,
  count: number,
  initialUp: Vec3 = [0, 1, 0],
): { position: Vec3; tangent: Vec3; normal: Vec3; binormal: Vec3 }[] => {
  const n = Math.max(2, count);
  const us = Array.from({ length: n }, (_, i) => i / (n - 1));
  const pos = us.map((u) => path.pointAt(u));
  const tan = us.map((u) => path.tangentAt(u));
  const cross = (a: Vec3, b: Vec3): Vec3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const dot = (a: Vec3, b: Vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  let r = normalize3(sub3(initialUp, scale3(tan[0], dot(initialUp, tan[0]))));
  if (length3(r) === 0) r = normalize3(cross(tan[0], [1, 0, 0]));
  const frames = [{ position: pos[0], tangent: tan[0], normal: r, binormal: cross(tan[0], r) }];
  for (let i = 0; i < n - 1; i++) {
    const v1 = sub3(pos[i + 1], pos[i]);
    const c1 = dot(v1, v1);
    if (c1 < 1e-18) {
      frames.push({ position: pos[i + 1], tangent: tan[i + 1], normal: r, binormal: cross(tan[i + 1], r) });
      continue;
    }
    const rL = sub3(r, scale3(v1, (2 / c1) * dot(v1, r)));
    const tL = sub3(tan[i], scale3(v1, (2 / c1) * dot(v1, tan[i])));
    const v2 = sub3(tan[i + 1], tL);
    const c2 = dot(v2, v2);
    r = c2 < 1e-18 ? rL : sub3(rL, scale3(v2, (2 / c2) * dot(v2, rL)));
    r = normalize3(r);
    frames.push({ position: pos[i + 1], tangent: tan[i + 1], normal: r, binormal: cross(tan[i + 1], r) });
  }
  return frames;
};
