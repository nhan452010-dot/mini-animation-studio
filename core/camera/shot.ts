import { type EasingFn, linear } from '../animation/easing';
import { clamp01 } from '../animation/math/scalar';
import type { CameraShot, CameraState } from './types';

/** Common timing options for all camera moves. */
export interface ShotTiming {
  /** Shot length in frames. */
  durationInFrames: number;
  /** Easing of the move over the whole shot (acceleration / deceleration). Default sine.inOut. */
  easing?: EasingFn;
}

/** Creates a shot from a function of eased progress u in [0, 1] (and raw time for secondary motion). */
export const defineShot = (
  name: string,
  { durationInFrames, easing = linear }: ShotTiming,
  at: (u: number, time: { frame: number; fps: number; seconds: number; t: number }) => CameraState,
): CameraShot => {
  if (!(durationInFrames > 0)) throw new RangeError(`${name}: durationInFrames must be > 0`);
  return {
    name,
    durationInFrames,
    evaluate(frame, fps) {
      const f = Math.min(Math.max(frame, 0), durationInFrames - 1);
      // t reaches exactly 1 on the last frame so moves land on their end pose.
      const t = durationInFrames > 1 ? clamp01(f / (durationInFrames - 1)) : 1;
      return at(easing(t), { frame: f, fps, seconds: f / fps, t });
    },
  };
};

/** Samples a shot at every frame (handy for tests, validation and plotting). */
export const sampleShot = (shot: CameraShot, fps: number, step = 1): CameraState[] => {
  const out: CameraState[] = [];
  for (let f = 0; f < shot.durationInFrames; f += step) out.push(shot.evaluate(f, fps));
  return out;
};
