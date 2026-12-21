/**
 * Shot modifiers: wrap a shot to add secondary motion or lens behaviour without
 * changing the underlying move. All are deterministic.
 */
import { createNoise, fbm2 } from '../animation/noise';
import type { Seed } from '../animation/random';
import { DEG2RAD } from '../animation/math/scalar';
import { type Vec3, add3 } from '../animation/math/vec';
import { quatMultiply, quatFromYawPitchRoll } from '../animation/math/quat';
import { type EasingFn } from '../animation/easing';
import type { CameraShot, CameraState, Lens } from './types';
import { depthOf } from './lookat';

const wrap = (shot: CameraShot, name: string, fn: (s: CameraState, frame: number, fps: number) => CameraState): CameraShot => ({
  name: `${shot.name}+${name}`,
  durationInFrames: shot.durationInFrames,
  evaluate: (frame, fps) => fn(shot.evaluate(frame, fps), frame, fps),
});

export interface ShakeOptions {
  seed?: Seed;
  /** Positional amplitude in world units. */
  position?: number;
  /** Rotational amplitude in degrees (yaw/pitch/roll). */
  rotation?: number;
  /** Dominant frequency in Hz. */
  frequency?: number;
  octaves?: number;
  /** Optional envelope (0..1) as a function of frame, e.g. to fade shake in/out. */
  envelope?: (frame: number, fps: number) => number;
}

/** Handheld / shake: smooth fractal noise on position and rotation. */
export const withShake = (shot: CameraShot, o: ShakeOptions = {}): CameraShot => {
  const noise = createNoise(o.seed ?? 'shake');
  const f = o.frequency ?? 0.8;
  const posAmp = o.position ?? 0.02;
  const rotAmp = (o.rotation ?? 0.4) * DEG2RAD;
  const oct = { octaves: o.octaves ?? 3 };
  return wrap(shot, 'shake', (s, frame, fps) => {
    const t = (frame / fps) * f;
    const env = o.envelope ? o.envelope(frame, fps) : 1;
    const n = (ch: number) => fbm2(noise, t, ch * 7.31 + 0.5, oct) * env;
    const dp: Vec3 = [n(0) * posAmp, n(1) * posAmp, n(2) * posAmp];
    const dq = quatFromYawPitchRoll(n(3) * rotAmp, n(4) * rotAmp, n(5) * rotAmp * 0.5);
    return { ...s, position: add3(s.position, dp), quaternion: quatMultiply(s.quaternion, dq) };
  });
};

/** Keeps focus on a (possibly moving) subject: focusDistance = view-space depth of the subject. */
export const withFocusOn = (shot: CameraShot, subject: Vec3 | ((seconds: number) => Vec3)): CameraShot =>
  wrap(shot, 'focus', (s, frame, fps) => {
    const p = typeof subject === 'function' ? subject(frame / fps) : subject;
    return { ...s, focusDistance: Math.max(1e-3, depthOf(s, p)) };
  });

/** Overrides lens values, optionally per frame. */
export const withLens = (shot: CameraShot, lens: Partial<Lens> | ((frame: number, fps: number) => Partial<Lens>)): CameraShot =>
  wrap(shot, 'lens', (s, frame, fps) => ({ ...s, ...(typeof lens === 'function' ? lens(frame, fps) : lens) }));

/** Retimes a shot with an easing over its duration (speed ramps), optionally to a new length. */
export const withRetime = (shot: CameraShot, easing: EasingFn, durationInFrames = shot.durationInFrames): CameraShot => ({
  name: `${shot.name}+retime`,
  durationInFrames,
  evaluate: (frame, fps) => {
    const span = Math.max(1, durationInFrames - 1);
    const t = Math.min(1, Math.max(0, frame / span));
    return shot.evaluate(easing(t) * (shot.durationInFrames - 1), fps);
  },
});

/** Adds a world-space offset (constant or animated). */
export const withOffset = (shot: CameraShot, offset: Vec3 | ((frame: number, fps: number) => Vec3)): CameraShot =>
  wrap(shot, 'offset', (s, frame, fps) => {
    const o = typeof offset === 'function' ? offset(frame, fps) : offset;
    return { ...s, position: add3(s.position, o), target: s.target ? add3(s.target, o) : undefined };
  });
