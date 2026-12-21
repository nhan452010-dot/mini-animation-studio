/**
 * Deterministic damped springs solved in closed form. The value at a frame is
 * computed analytically from time, so it is identical regardless of fps
 * sampling, render order or parallel rendering (no step-by-step integration).
 */

export interface SpringConfig {
  /** Mass (default 1). */
  mass?: number;
  /** Stiffness k (default 100). */
  stiffness?: number;
  /** Damping coefficient c (default 10). */
  damping?: number;
  /** When true the value never passes the target (default false). */
  overshootClamping?: boolean;
}

export interface SpringState {
  value: number;
  velocity: number;
}

const resolve = (c: SpringConfig) => {
  const m = c.mass ?? 1;
  const k = c.stiffness ?? 100;
  const d = c.damping ?? 10;
  if (m <= 0 || k <= 0 || d < 0) throw new RangeError('spring: mass and stiffness must be > 0, damping >= 0');
  const w0 = Math.sqrt(k / m);
  const zeta = d / (2 * Math.sqrt(k * m));
  return { w0, zeta, clamp: c.overshootClamping ?? false };
};

/** Damping ratio of a config: < 1 bouncy, 1 critical, > 1 overdamped. */
export const dampingRatio = (config: SpringConfig = {}): number => resolve(config).zeta;

/**
 * Exact state of a spring that starts at `from` with `velocity` (units/second)
 * and is pulled towards `to`, after `t` seconds.
 */
export const springState = (
  t: number,
  from: number,
  to: number,
  config: SpringConfig = {},
  velocity = 0,
): SpringState => {
  if (t <= 0) return { value: from, velocity };
  const { w0, zeta, clamp } = resolve(config);
  const x0 = from - to;
  const v0 = velocity;
  let x: number, v: number;
  if (zeta < 1 - 1e-9) {
    const wd = w0 * Math.sqrt(1 - zeta * zeta);
    const e = Math.exp(-zeta * w0 * t);
    const A = x0;
    const B = (v0 + zeta * w0 * x0) / wd;
    const cos = Math.cos(wd * t), sin = Math.sin(wd * t);
    x = e * (A * cos + B * sin);
    v = e * ((B * wd - zeta * w0 * A) * cos - (A * wd + zeta * w0 * B) * sin);
  } else if (zeta <= 1 + 1e-9) {
    const e = Math.exp(-w0 * t);
    const B = v0 + w0 * x0;
    x = e * (x0 + B * t);
    v = e * (B - w0 * (x0 + B * t));
  } else {
    const s = Math.sqrt(zeta * zeta - 1);
    const r1 = -w0 * (zeta - s);
    const r2 = -w0 * (zeta + s);
    const c2 = (v0 - r1 * x0) / (r2 - r1);
    const c1 = x0 - c2;
    const e1 = Math.exp(r1 * t), e2 = Math.exp(r2 * t);
    x = c1 * e1 + c2 * e2;
    v = c1 * r1 * e1 + c2 * r2 * e2;
  }
  if (clamp && x0 !== 0 && Math.sign(x) !== Math.sign(x0)) return { value: to, velocity: 0 };
  return { value: to + x, velocity: v };
};

export interface SpringOptions {
  frame: number;
  fps: number;
  from?: number;
  to?: number;
  config?: SpringConfig;
  /** Frames to wait before the spring starts. */
  delay?: number;
  /** Initial velocity in units per second. */
  velocity?: number;
}

/** Spring value at a frame (default 0 -> 1). */
export const spring = ({ frame, fps, from = 0, to = 1, config = {}, delay = 0, velocity = 0 }: SpringOptions): number =>
  springState((frame - delay) / fps, from, to, config, velocity).value;

/**
 * Time (seconds) after which the spring stays within `threshold` of the target
 * (relative to the 0->1 travel) and its speed stays below `threshold` per second.
 */
export const springSettleTime = (config: SpringConfig = {}, threshold = 0.001, velocity = 0, maxSeconds = 60): number => {
  const dt = 1 / 240;
  let last = 0;
  for (let t = 0; t <= maxSeconds; t += dt) {
    const s = springState(t, 0, 1, config, velocity);
    if (Math.abs(s.value - 1) > threshold || Math.abs(s.velocity) > threshold * 10) last = t + dt;
  }
  return last;
};

/** Settle duration in frames, rounded up. */
export const springDurationInFrames = (fps: number, config: SpringConfig = {}, threshold = 0.001): number =>
  Math.ceil(springSettleTime(config, threshold) * fps);

/**
 * Designer-friendly parameterization: perceptual `duration` (seconds) and `bounce`
 * in [-1, 1) (0 = critically damped, > 0 bouncier, < 0 overdamped). Mass is 1.
 */
export const springFromDuration = (duration: number, bounce = 0): Required<Omit<SpringConfig, 'overshootClamping'>> => {
  if (duration <= 0) throw new RangeError('springFromDuration: duration must be > 0');
  const w0 = (2 * Math.PI) / duration;
  const zeta = bounce >= 0 ? 1 - bounce : 1 / (1 + bounce);
  return { mass: 1, stiffness: w0 * w0, damping: 2 * zeta * w0 };
};
