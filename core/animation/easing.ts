/**
 * Easing functions. Each maps normalized time t in [0, 1] to progress, with
 * f(0) = 0 and f(1) = 1 (back/elastic overshoot in between by design).
 * Inputs outside [0, 1] are clamped so callers never extrapolate by accident.
 */
import { clamp01 } from './math/scalar';

export type EasingFn = (t: number) => number;

const c1 = 1.70158;
const c2 = c1 * 1.525;
const c3 = c1 + 1;
const c4 = (2 * Math.PI) / 3;
const c5 = (2 * Math.PI) / 4.5;

const bounceOut = (t: number): number => {
  const n1 = 7.5625;
  const d1 = 2.75;
  if (t < 1 / d1) return n1 * t * t;
  if (t < 2 / d1) return n1 * (t -= 1.5 / d1) * t + 0.75;
  if (t < 2.5 / d1) return n1 * (t -= 2.25 / d1) * t + 0.9375;
  return n1 * (t -= 2.625 / d1) * t + 0.984375;
};

/** Wraps a raw curve so input is clamped and endpoints are exact. */
const exact = (fn: EasingFn): EasingFn => (t) => {
  const x = clamp01(t);
  if (x === 0) return 0;
  if (x === 1) return 1;
  return fn(x);
};

/** Builds in / out / inOut variants from an ease-in curve. */
const family = (easeIn: EasingFn) => ({
  in: exact(easeIn),
  out: exact((t) => 1 - easeIn(1 - t)),
  inOut: exact((t) => (t < 0.5 ? easeIn(2 * t) / 2 : 1 - easeIn(2 - 2 * t) / 2)),
});

export const linear: EasingFn = (t) => clamp01(t);

export const Easing = {
  linear,
  quad: family((t) => t * t),
  cubic: family((t) => t * t * t),
  quart: family((t) => t * t * t * t),
  quint: family((t) => t * t * t * t * t),
  sine: family((t) => 1 - Math.cos((t * Math.PI) / 2)),
  expo: family((t) => Math.pow(2, 10 * t - 10)),
  circ: family((t) => 1 - Math.sqrt(1 - t * t)),
  back: {
    in: exact((t) => c3 * t * t * t - c1 * t * t),
    out: exact((t) => 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2)),
    inOut: exact((t) =>
      t < 0.5
        ? (Math.pow(2 * t, 2) * ((c2 + 1) * 2 * t - c2)) / 2
        : (Math.pow(2 * t - 2, 2) * ((c2 + 1) * (t * 2 - 2) + c2) + 2) / 2,
    ),
  },
  elastic: {
    in: exact((t) => -Math.pow(2, 10 * t - 10) * Math.sin((t * 10 - 10.75) * c4)),
    out: exact((t) => Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * c4) + 1),
    inOut: exact((t) =>
      t < 0.5
        ? -(Math.pow(2, 20 * t - 10) * Math.sin((20 * t - 11.125) * c5)) / 2
        : (Math.pow(2, -20 * t + 10) * Math.sin((20 * t - 11.125) * c5)) / 2 + 1,
    ),
  },
  bounce: {
    in: exact((t) => 1 - bounceOut(1 - t)),
    out: exact(bounceOut),
    inOut: exact((t) => (t < 0.5 ? (1 - bounceOut(1 - 2 * t)) / 2 : (1 + bounceOut(2 * t - 1)) / 2)),
  },
} as const;

/** Configurable back easing (overshoot amount, 1.70158 = classic 10%). */
export const backOut = (overshoot = c1): EasingFn =>
  exact((t) => 1 + (overshoot + 1) * Math.pow(t - 1, 3) + overshoot * Math.pow(t - 1, 2));
export const backIn = (overshoot = c1): EasingFn =>
  exact((t) => (overshoot + 1) * t * t * t - overshoot * t * t);

/** Power easing with arbitrary exponent (in / out / inOut). */
export const power = (exponent: number) => family((t) => Math.pow(t, exponent));

/**
 * CSS-style cubic-bezier(x1, y1, x2, y2). x1 and x2 must be in [0, 1].
 * Solved with Newton iterations and a bisection fallback, so results are deterministic.
 */
export const cubicBezier = (x1: number, y1: number, x2: number, y2: number): EasingFn => {
  if (x1 < 0 || x1 > 1 || x2 < 0 || x2 > 1) {
    throw new RangeError('cubicBezier: x1 and x2 must be within [0, 1]');
  }
  const ax = 3 * x1 - 3 * x2 + 1, bx = 3 * x2 - 6 * x1, cx = 3 * x1;
  const ay = 3 * y1 - 3 * y2 + 1, by = 3 * y2 - 6 * y1, cy = 3 * y1;
  const sampleX = (s: number) => ((ax * s + bx) * s + cx) * s;
  const sampleY = (s: number) => ((ay * s + by) * s + cy) * s;
  const slopeX = (s: number) => (3 * ax * s + 2 * bx) * s + cx;
  const solve = (x: number): number => {
    let s = x;
    for (let i = 0; i < 8; i++) {
      const err = sampleX(s) - x;
      if (Math.abs(err) < 1e-7) return s;
      const d = slopeX(s);
      if (Math.abs(d) < 1e-6) break;
      s -= err / d;
    }
    let lo = 0, hi = 1;
    s = x;
    for (let i = 0; i < 40; i++) {
      const v = sampleX(s);
      if (Math.abs(v - x) < 1e-7) break;
      if (v < x) lo = s; else hi = s;
      s = (lo + hi) / 2;
    }
    return s;
  };
  return exact((t) => sampleY(solve(t)));
};

/** Stepped easing with n steps ('end' jumps at the end of each step, like CSS steps(n, end)). */
export const steps = (n: number, position: 'start' | 'end' = 'end'): EasingFn => {
  const count = Math.max(1, Math.floor(n));
  return (t) => {
    const x = clamp01(t);
    if (x === 1) return 1;
    const k = position === 'start' ? Math.ceil(x * count) : Math.floor(x * count);
    return Math.min(1, k / count);
  };
};

/** Mirrors an ease-in into its ease-out counterpart (and vice versa). */
export const reverseEasing = (fn: EasingFn): EasingFn => (t) => 1 - fn(1 - clamp01(t));

/** Turns any easing into a symmetric in-out curve. */
export const inOut = (fn: EasingFn): EasingFn => (t) => {
  const x = clamp01(t);
  return x < 0.5 ? fn(2 * x) / 2 : 1 - fn(2 - 2 * x) / 2;
};

/** Chains easings: first runs over [0, split], second over [split, 1], meeting at `mid`. */
export const chainEasing = (a: EasingFn, b: EasingFn, split = 0.5, mid = 0.5): EasingFn => (t) => {
  const x = clamp01(t);
  if (x <= split) return split === 0 ? mid : a(x / split) * mid;
  return mid + b((x - split) / (1 - split)) * (1 - mid);
};

export const easingNames = [
  'linear',
  ...(['quad', 'cubic', 'quart', 'quint', 'sine', 'expo', 'circ', 'back', 'elastic', 'bounce'] as const).flatMap(
    (n) => [`${n}.in`, `${n}.out`, `${n}.inOut`],
  ),
] as const;

/** Looks up an easing by name, e.g. "cubic.inOut" or "linear". Useful for JSON configs. */
export const getEasing = (name: string): EasingFn => {
  if (name === 'linear') return linear;
  const [family, variant] = name.split('.') as [string, string];
  const fam = (Easing as unknown as Record<string, Record<string, EasingFn>>)[family];
  const fn = fam?.[variant];
  if (!fn) throw new Error(`Unknown easing "${name}"`);
  return fn;
};
