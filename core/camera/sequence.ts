/**
 * Camera blending and shot sequencing.
 */
import { type EasingFn, Easing } from '../animation/easing';
import { lerp } from '../animation/math/scalar';
import { lerp3 } from '../animation/math/vec';
import { quatSlerp } from '../animation/math/quat';
import type { CameraShot, CameraState } from './types';

/**
 * Blends two camera states: position lerp, orientation slerp (shortest arc),
 * FOV lerp, focus distance interpolated in diopters (1/d) like a focus ring.
 */
export const blendCameraStates = (a: CameraState, b: CameraState, t: number): CameraState => {
  if (t <= 0) return a;
  if (t >= 1) return b;
  const inv = (d: number) => 1 / Math.max(1e-6, d);
  return {
    position: lerp3(a.position, b.position, t),
    quaternion: quatSlerp(a.quaternion, b.quaternion, t),
    fov: lerp(a.fov, b.fov, t),
    near: lerp(a.near, b.near, t),
    far: lerp(a.far, b.far, t),
    focusDistance: 1 / lerp(inv(a.focusDistance), inv(b.focusDistance), t),
    aperture: lerp(a.aperture, b.aperture, t),
    target: a.target && b.target ? lerp3(a.target, b.target, t) : t < 0.5 ? a.target : b.target,
  };
};

export type Transition = { type: 'cut' } | { type: 'blend'; durationInFrames: number; easing?: EasingFn };

export interface SequenceEntry {
  shot: CameraShot;
  /** Transition INTO this shot from the previous one (ignored for the first). Default cut. */
  transition?: Transition;
}

export interface CameraSequence extends CameraShot {
  /** Start frame of each shot within the sequence. */
  readonly starts: readonly number[];
  /** Frames where a hard cut happens (intentional discontinuities, for QA). */
  readonly cuts: readonly number[];
}

/**
 * Plays shots back to back. A 'blend' transition overlaps the end of the previous
 * shot with the start of the next one for its duration, and both keep moving
 * during the blend, so there is no stop at the seam.
 */
export const cameraSequence = (entries: readonly SequenceEntry[], name = 'sequence'): CameraSequence => {
  if (entries.length === 0) throw new Error('cameraSequence: no shots');
  const starts: number[] = [];
  const cuts: number[] = [];
  let cursor = 0;
  entries.forEach((e, i) => {
    if (i === 0) { starts.push(0); cursor = e.shot.durationInFrames; return; }
    const tr = e.transition ?? { type: 'cut' };
    const overlap = tr.type === 'blend' ? Math.min(tr.durationInFrames, entries[i - 1].shot.durationInFrames, e.shot.durationInFrames) : 0;
    const start = cursor - overlap;
    starts.push(start);
    if (tr.type === 'cut') cuts.push(start);
    cursor = start + e.shot.durationInFrames;
  });
  const durationInFrames = cursor;

  return {
    name,
    durationInFrames,
    starts,
    cuts,
    evaluate(frame, fps) {
      const f = Math.min(Math.max(frame, 0), durationInFrames - 1);
      // Last shot whose start <= f.
      let i = 0;
      while (i < entries.length - 1 && f >= starts[i + 1]) i++;
      const cur = entries[i];
      const state = cur.shot.evaluate(f - starts[i], fps);
      const tr = cur.transition;
      if (i > 0 && tr && tr.type === 'blend') {
        const prevEnd = starts[i - 1] + entries[i - 1].shot.durationInFrames;
        const overlap = prevEnd - starts[i];
        if (overlap > 0 && f < prevEnd) {
          const prev = entries[i - 1].shot.evaluate(f - starts[i - 1], fps);
          const t = (f - starts[i] + 1) / (overlap + 1);
          return blendCameraStates(prev, state, (tr.easing ?? Easing.sine.inOut)(t));
        }
      }
      return state;
    },
  };
};
