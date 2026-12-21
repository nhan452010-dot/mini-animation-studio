/**
 * Core camera types. Units: world units are treated as meters for lens/DOF math;
 * angles in the public API are degrees unless a name says otherwise.
 * Conventions (same as Three.js): right-handed, +Y up, the camera looks down local -Z.
 */
import type { Quat } from '../animation/math/quat';
import type { Vec3 } from '../animation/math/vec';

export interface Lens {
  /** Vertical field of view in degrees. */
  fov: number;
  near: number;
  far: number;
  /** Distance from the camera to the plane of sharp focus (world units). */
  focusDistance: number;
  /** f-stop (smaller = shallower depth of field). */
  aperture: number;
}

export interface CameraState extends Lens {
  position: Vec3;
  quaternion: Quat;
  /** Point the camera is aimed at, when the move defines one (for visualization/focus). */
  target?: Vec3;
}

/**
 * A shot is a pure function of (frame, fps) over [0, durationInFrames).
 * Frames outside the range are clamped by the helpers that consume shots.
 */
export interface CameraShot {
  readonly name: string;
  readonly durationInFrames: number;
  evaluate(frame: number, fps: number): CameraState;
}

export const DEFAULT_LENS: Lens = {
  fov: 40,
  near: 0.1,
  far: 1000,
  focusDistance: 10,
  aperture: 5.6,
};
