import { quatLookAt, quatForward, type Quat } from '../animation/math/quat';
import { type Vec3, distance3, add3, scale3, dot3, sub3 } from '../animation/math/vec';
import { type CameraState, type Lens, DEFAULT_LENS } from './types';

/** Builds a camera state at `position` looking at `target`. Focus defaults to the target distance. */
export const lookAtState = (position: Vec3, target: Vec3, lens: Partial<Lens> = {}, up: Vec3 = [0, 1, 0]): CameraState => ({
  ...DEFAULT_LENS,
  focusDistance: Math.max(1e-3, distance3(position, target)),
  ...lens,
  position,
  quaternion: quatLookAt(position, target, up),
  target,
});

/** Camera state from position + explicit orientation. */
export const orientedState = (position: Vec3, quaternion: Quat, lens: Partial<Lens> = {}): CameraState => ({
  ...DEFAULT_LENS,
  ...lens,
  position,
  quaternion,
});

export const cameraForward = (s: CameraState): Vec3 => quatForward(s.quaternion);

/** Point `distance` units in front of the camera. */
export const pointInFront = (s: CameraState, distance: number): Vec3 => add3(s.position, scale3(cameraForward(s), distance));

/** View-space depth of a world point (distance along the view axis; negative = behind). */
export const depthOf = (s: CameraState, point: Vec3): number => dot3(sub3(point, s.position), cameraForward(s));
