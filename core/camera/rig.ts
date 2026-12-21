/**
 * Hierarchical camera rig, modelled on physical rigs:
 *   base position -> yaw (pan) -> pitch (tilt) -> arm (boom back from the pivot) -> roll
 * Animating rig parameters instead of raw positions keeps motion readable
 * (e.g. "pan 30 degrees while booming out") and avoids accidental flips.
 */
import { DEG2RAD } from '../animation/math/scalar';
import { type Vec3, add3 } from '../animation/math/vec';
import { quatFromYawPitchRoll, quatRotate } from '../animation/math/quat';
import type { CameraShot, CameraState, Lens } from './types';
import { DEFAULT_LENS } from './types';

export interface RigParams {
  /** Pivot position (what the rig rotates around). */
  pivot: Vec3;
  /** Pan in degrees (around world +Y). 0 = looking toward -Z. */
  yaw?: number;
  /** Tilt in degrees (positive = looking up). */
  pitch?: number;
  /** Roll / dutch angle in degrees. */
  roll?: number;
  /** Distance of the camera behind the pivot along the view axis (0 = camera at pivot). */
  arm?: number;
  /** Local offset of the camera after rotation (x right, y up, z back), e.g. for over-the-shoulder framing. */
  offset?: Vec3;
  lens?: Partial<Lens>;
}

/** Evaluates a rig pose to a camera state. With arm > 0 the camera orbits the pivot and aims at it. */
export const rigState = (r: RigParams): CameraState => {
  const q = quatFromYawPitchRoll((r.yaw ?? 0) * DEG2RAD, (r.pitch ?? 0) * DEG2RAD, (r.roll ?? 0) * DEG2RAD);
  const local: Vec3 = [r.offset?.[0] ?? 0, r.offset?.[1] ?? 0, (r.offset?.[2] ?? 0) + (r.arm ?? 0)];
  const position = add3(r.pivot, quatRotate(q, local));
  const arm = r.arm ?? 0;
  return {
    ...DEFAULT_LENS,
    ...(arm > 0 ? { focusDistance: arm } : {}),
    ...r.lens,
    position,
    quaternion: q,
    target: arm > 0 ? r.pivot : undefined,
  };
};

/** A shot driven by rig parameters as a function of (frame, fps). */
export const rigShot = (
  name: string,
  durationInFrames: number,
  params: (frame: number, fps: number) => RigParams,
): CameraShot => ({
  name,
  durationInFrames,
  evaluate: (frame, fps) => rigState(params(Math.min(Math.max(frame, 0), durationInFrames - 1), fps)),
});
